"""Explicit parking observation on the existing task-station owner loop."""
import _cr12_task_station_parking_observation_profile as contract
import run_cr12_mounted_transfer as mounted
from run_cr12_task_station_planar_motion import run_planar

def run_observation(args, frozen, recorder, app, resources):
    return run_planar(args,frozen,recorder,app,resources,candidate_contract=contract)

def main(argv=None):
    from _cr12_task_station_parking_observation_supervision import validate_frozen
    from _cr12_compact_closeout_io import CompactRecorder
    return mounted.main(argv,candidate_contract=contract,validator=validate_frozen,
        runner=run_observation,recorder_type=CompactRecorder)

if __name__=='__main__':raise SystemExit(main())

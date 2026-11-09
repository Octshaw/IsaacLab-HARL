"""Thin owned-App entry for the explicitly authorized common M2 baseline."""
import _cr12_multi_robot_profile as contract
import run_cr12_mounted_transfer as mounted

def run_multi_robot(args,frozen,recorder,app,resources):
    from _cr12_multi_robot_runtime import run_multi_robot_baseline
    return run_multi_robot_baseline(args,frozen,recorder,app,resources)

def main(argv=None):
    from _cr12_multi_robot_supervision import validate_frozen
    from _cr12_compact_closeout_io import CompactRecorder
    return mounted.main(argv,candidate_contract=contract,validator=validate_frozen,
        runner=run_multi_robot,recorder_type=CompactRecorder)

if __name__=='__main__':raise SystemExit(main())

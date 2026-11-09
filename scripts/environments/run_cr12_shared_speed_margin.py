"""One owned shared nearest episode using the approved planning margin policy."""
import _cr12_shared_speed_margin_profile as contract
import run_cr12_mounted_transfer as mounted


def run_shared(args, frozen, recorder, app, resources):
    from _cr12_multi_robot_runtime import run_multi_robot_baseline
    return run_multi_robot_baseline(args, frozen, recorder, app, resources,
                                   candidate_contract=contract)


def main(argv=None):
    from _cr12_shared_speed_margin_supervision import validate_frozen
    from _cr12_compact_closeout_io import CompactRecorder
    return mounted.main(argv, candidate_contract=contract, validator=validate_frozen,
                        runner=run_shared, recorder_type=CompactRecorder)


if __name__ == '__main__':
    raise SystemExit(main())

"""Independent speed-margin group: exactly one available owned attempt, 13000 s."""
import argparse
from pathlib import Path
import supervise_cr12_carrier_poisson_reference as shared
from supervise_cr12_mounted_transfer import main as mounted_main


def configure(run_group=None,*,closeout_contract=None,wait_policy=None,normal_watchdog_s=None,scenario='baseline',shared_learning=False,shared_learned_eval=False):
    shared.configure_shared_speed_margin(output=run_group,closeout_contract=closeout_contract,
        wait_policy=wait_policy,normal_watchdog_s=normal_watchdog_s,scenario=scenario,shared_learning=shared_learning,shared_learned_eval=shared_learned_eval)
    return shared


def main(argv=None):
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--scenario',choices=('baseline','integrated-demo','central-camera-check','staggered-multidirection-demo','layout-b-m3n50-probe','layout-b-m3n50-first-requests','layout-b-m3n50-reselected-first-requests','layout-b-m3n50-controlled-first-requests','layout-b-m3n50-controlled-short120','layout-b-m3n50-controlled-long27000','layout-b-m3n50-controlled-goal-complete','layout-b-m3n50-tracking-diagnostic-4320'),default='baseline')
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument('--shared-learning',action='store_true')
    modes.add_argument('--shared-learned-eval',action='store_true')
    parser.add_argument('--run-group', type=Path)
    parser.add_argument('--closeout-contract',choices=('failed_closeout_v1',))
    parser.add_argument('--wait-policy',choices=('fixed_5s_active_scope_v1',))
    parser.add_argument('--normal-watchdog-s',type=float)
    args, rest = parser.parse_known_args(argv)
    return mounted_main(configure_callback=lambda: configure(args.run_group,
        closeout_contract=args.closeout_contract,wait_policy=args.wait_policy,
        normal_watchdog_s=args.normal_watchdog_s,scenario=args.scenario,shared_learning=args.shared_learning,shared_learned_eval=args.shared_learned_eval), argv=rest)


if __name__ == '__main__':
    raise SystemExit(main())

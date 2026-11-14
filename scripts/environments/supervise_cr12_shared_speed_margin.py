"""Independent speed-margin group: exactly one available owned attempt, 13000 s."""
import argparse
from pathlib import Path
import supervise_cr12_carrier_poisson_reference as shared
from supervise_cr12_mounted_transfer import main as mounted_main


def configure(run_group=None,*,closeout_contract=None,wait_policy=None,normal_watchdog_s=None,scenario='baseline'):
    shared.configure_shared_speed_margin(output=run_group,closeout_contract=closeout_contract,
        wait_policy=wait_policy,normal_watchdog_s=normal_watchdog_s,scenario=scenario)
    return shared


def main(argv=None):
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--scenario',choices=('baseline','integrated-demo','central-camera-check','staggered-multidirection-demo'),default='baseline')
    parser.add_argument('--run-group', type=Path)
    parser.add_argument('--closeout-contract',choices=('failed_closeout_v1',))
    parser.add_argument('--wait-policy',choices=('fixed_5s_active_scope_v1',))
    parser.add_argument('--normal-watchdog-s',type=float)
    args, rest = parser.parse_known_args(argv)
    return mounted_main(configure_callback=lambda: configure(args.run_group,
        closeout_contract=args.closeout_contract,wait_policy=args.wait_policy,
        normal_watchdog_s=args.normal_watchdog_s,scenario=args.scenario), argv=rest)


if __name__ == '__main__':
    raise SystemExit(main())

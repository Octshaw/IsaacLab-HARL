"""Independent shared evaluation: at most two owned Apps and 23000 seconds."""
import argparse
from pathlib import Path
import supervise_cr12_carrier_poisson_reference as shared
from supervise_cr12_mounted_transfer import main as mounted_main

def configure(run_group=None):
    shared.configure_shared_evaluation(output=run_group)
    return shared

def main(argv=None):
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--run-group',type=Path)
    args,rest=parser.parse_known_args(argv)
    return mounted_main(configure_callback=lambda:configure(args.run_group),argv=rest)

if __name__=='__main__':raise SystemExit(main())

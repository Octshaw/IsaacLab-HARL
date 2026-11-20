"""N28 uses the same Windows Job supervisor, exactly one App slot."""
import argparse
from pathlib import Path
import _cr12_high_configuration_probe as c
import _cr12_high_configuration_supervision as review
import supervise_cr12_carrier_poisson_reference as shared
import supervise_cr12_mounted_transfer as entry

def configure(output):
    shared.configure_mounted_transfer();c.OUTPUT=Path(output).resolve()
    shared.OUTPUT=c.OUTPUT;shared.CANDIDATE=c.CANDIDATE;shared.LIMITS=c.LIMITS
    shared.LEDGER_SCHEMA='cr12_high_configuration_single_app_ledger_v1';shared.RECOVERY_ROLES=set(c.ACTIVE_CASES)
    shared.app_limit=lambda:1;shared.cumulative_tree_limit=lambda:1800
    shared.transfer_helpers=lambda candidate=None:review
    return shared

def main(argv=None):
    parser=argparse.ArgumentParser(add_help=False);parser.add_argument('--output',type=Path,required=True)
    selected,remaining=parser.parse_known_args(argv)
    return entry.main(configure_callback=lambda:configure(selected.output),argv=remaining)

if __name__=='__main__':raise SystemExit(main())

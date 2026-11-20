"""Single explicit N25 run group using the established Windows Job supervisor."""
import argparse
from pathlib import Path
import sys
from types import SimpleNamespace
import _cr12_isolated_drive_probe as c
import _cr12_isolated_drive_supervision as review
import supervise_cr12_carrier_poisson_reference as shared
import supervise_cr12_mounted_transfer as entry
_build_command=shared.build_command

def configure(output,experiment=c.BASELINE):
    shared.configure_mounted_transfer()
    selected=c.select_contract(experiment);selected.OUTPUT=Path(output).resolve()
    shared.OUTPUT=selected.OUTPUT;shared.CANDIDATE=selected.CANDIDATE;shared.LIMITS=c.LIMITS
    shared.LEDGER_SCHEMA='cr12_isolated_drive_single_app_ledger_v1';shared.RECOVERY_ROLES=set(c.ACTIVE_CASES)
    shared.app_limit=lambda:1
    shared.cumulative_tree_limit=lambda:1800
    helper=SimpleNamespace(**{name:getattr(review,name) for name in ('REQUIRED','ENTRY','admit_case','same_execution','outcome','completion_checks')},
        contract=selected,validate_frozen=lambda frozen,index=None:review.validate_frozen(frozen,index=index,experiment=experiment))
    shared.transfer_helpers=lambda candidate=None:helper
    shared.build_command=lambda attempt,frozen:(_build_command(attempt,frozen)+
        (['--experiment',experiment] if experiment!=c.BASELINE else []))
    return shared
def main(argv=None):
    parser=argparse.ArgumentParser(add_help=False);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--experiment',choices=[c.BASELINE,c.ZERO_GRAVITY],default=c.BASELINE)
    selected,remaining=parser.parse_known_args(argv)
    return entry.main(configure_callback=lambda:configure(selected.output,selected.experiment),argv=remaining)
if __name__=='__main__':raise SystemExit(main())
